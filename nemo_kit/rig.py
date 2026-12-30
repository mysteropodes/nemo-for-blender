"""Shapper pour Blender : des pins en chaînes, posés sur un calque, le plient comme un bras. Portage de Shapper Pins, une extension After du même auteur.
Chaque pin est un nul attaché au calque, avec ses clés. La déformation est faite de nœuds : elle se rend sans l'extension.
Ressorts, gravité et vent sont calculés d'avance, image par image, et refaits tout seuls quand l'animation change."""
import json
import zlib
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty
from . import expr_notes, expr_valeurs, exprs, fx_geo, rig_math as rm, rig_shape
from .comp import PX
from .reperes import T, in_comp
from .rig_noeuds import _body, _follower, _socket
from .rig_shape import AT, MOD, WHO, chains, rest

KINDS = {"MESH", "CURVE", "FONT", "GREASEPENCIL"}


def _set(p, n):
    """Les réglages de la déformation changent sans refaire les nœuds"""
    def f(self, context):
        o = self.id_data
        for x in (o, o.get("ak_suiveur")):
            m = x.modifiers.get(MOD) if isinstance(x, bpy.types.Object) else None
            q = _socket(m, n) if m else None
            if q:
                getattr(m.properties.inputs, q).value = getattr(self, p)
                x.update_tag()
        if p == "stiff":                                # influences rangées sur la forme : on les refait
            rig_shape.weigh(o, pins(o))
    return f


def _phys(self, context):
    dirty.add(self.id_data.name)


def _zone(self, context):
    if pins(self.id_data):
        build(self.id_data)


def _on(self, context):
    o = self.id_data
    if pins(o) and bool(live(o)) != bool(o.get("ak_rig_sim")):
        build(o)
    dirty.add(o.name)


class Rig(bpy.types.PropertyGroup):
    stiff: FloatProperty(name="Raideur", description="Haute : chaque point suit surtout le pin le plus proche. Basse : tout le calque accompagne", default=1, min=.2, max=6, soft_min=.5, soft_max=4, update=_set("stiff", "stiff"))
    cuts: IntProperty(name="Souplesse", description="Points ajoutés entre deux points du tracé pour qu'il plie bien. La forme de départ ne change pas", default=2, min=0, max=24, update=_set("cuts", "cuts"))
    zone: EnumProperty(name="Influences", items=[("FORM", "Suivre la forme", "La distance entre un point et un pin se mesure dans la forme, sans traverser le vide : deux membres proches ne se tirent plus l'un l'autre"),
                                                 ("LINE", "Distance", "Tout droit, à travers le vide : le calcul des premières versions")], default="LINE", update=_zone)
    vol: FloatProperty(name="Garder le volume", description="Un membre plié garde sa largeur. À 0, il s'amincit de part et d'autre du pli", default=0, min=0, max=1, subtype="FACTOR", update=_set("vol", "volume"))
    amount: FloatProperty(name="Quantité", description="0 : pas de physique. 100 : le ressort au complet", default=0, min=0, max=200, soft_max=100, subtype="PERCENTAGE", precision=0, update=_on)
    freq: FloatProperty(name="Fréquence", description="Battements par seconde du ressort : haute, c'est raide ; basse, c'est mou", default=2, min=.05, max=20, soft_max=8, update=_phys)
    damp: FloatProperty(name="Amortissement", description="À quelle vitesse le balancement s'arrête", default=30, min=0, max=100, subtype="PERCENTAGE", precision=0, update=_phys)
    inertia: FloatProperty(name="Inertie", description="Combien les pins traînent quand la chaîne bouge", default=1, min=0, max=2, soft_max=1, update=_phys)
    gravity: FloatProperty(name="Gravité", description="Positive, elle tire vers le bas", default=0, min=-500, max=500, soft_min=-100, soft_max=100, update=_phys)
    follow: BoolProperty(name="Réagir au mouvement du calque", description="La chaîne se balance aussi quand le calque, ou son parent, se déplace ou tourne", default=True, update=_phys)
    mode: EnumProperty(name="Vent", items=[("1", "Constant", ""), ("2", "Vague", "Un aller-retour régulier"), ("3", "Rafales", "Des coups irréguliers"), ("4", "Vague et rafales", "")], default="2", update=_phys)
    wind: FloatProperty(name="Force", default=0, min=-1000, max=1000, soft_min=0, soft_max=200, update=_phys)
    wfreq: FloatProperty(name="Rythme", description="Vagues par seconde", default=1, min=0, max=20, soft_max=5, update=_phys)
    woff: FloatProperty(name="Décalage", description="Retard d'un pin sur le précédent : la vague court le long de la chaîne", default=25, min=-200, max=200, soft_min=0, soft_max=100, subtype="PERCENTAGE", precision=0, update=_phys)
    wdir: FloatProperty(name="Direction", description="0 : vers la droite. 90 : vers le bas", default=0, min=-360, max=360, update=_phys)
    listed: BoolProperty(name="Pins dans la timeline", description="Montrer les pins sous leur calque", default=True)


# ---------------------------------------------------------------- les données
def pins(o):
    return sorted((c for c in o.children if c.get(AT)), key=lambda c: c[AT])


def able(o):
    return o is not None and o.type in KINDS and bool(o.get("ak_calque")) and not o.get("ak_volume") and "ak_modele3d" not in o


def of(o):
    """Le calque dont on règle le rig : lui-même, ou celui du pin choisi"""
    if o is None:
        return None
    if o.get(AT) and o.parent:
        return o.parent
    return o if able(o) else None


def live(o):
    """Pins qui ont un os derrière eux et de la physique → leurs rangs"""
    if o.ak_rig.amount <= 0:
        return []
    return [k for k, (a, _b) in enumerate(rm.spans(chains(pins(o)))) if a != k]


def count(o):
    return sum(len(s.bezier_points) for s in o.data.splines) if o.type == "CURVE" else 0


def hand(o):
    """Influences réglées à la main : {rang du point: {numéro du pin: part}}"""
    try:
        q = json.loads(o.get("ak_poids", "{}"))
    except (TypeError, ValueError):
        return {}
    return {int(k): v for k, v in q.get("p", {}).items()} if q.get("n") == count(o) else {}


def keep_hand(o, H):
    if H:
        o["ak_poids"] = json.dumps({"n": count(o), "p": H})
    elif "ak_poids" in o:
        del o["ak_poids"]


def matrix(o, P, L=None):
    """Influences des points P (pixels), réglages à la main compris"""
    L = L if L is not None else pins(o)
    x = rig_shape.cage(o)
    W, H = rig_shape.read(x, P, len(L)) if x else rm.weights(P, rest(L), chains(L), o.ak_rig.stiff), hand(o)
    if H and len(P) == count(o):
        for i, q in H.items():
            W[i] = [q.get(str(c[AT]), 0.0) for c in L]
    return W


def _scrap(g):
    """Jette un groupe de nœuds devenu inutile, et ceux qu'il contient"""
    if g and not g.users:
        inner = {n.node_tree for n in g.nodes if n.bl_idname == "GeometryNodeGroup" and n.node_tree}
        bpy.data.node_groups.remove(g)
        for q in inner:
            _scrap(q)


def _drop(o, name=MOD):
    m, ad = o.modifiers.get(name), o.animation_data
    for d in [d for d in ad.drivers if d.data_path.startswith(f'modifiers["{name}"]')] if ad else ():
        ad.drivers.remove(d)
    if m:
        g = m.node_group
        o.modifiers.remove(m)
        _scrap(g)


def _mount(o, name, floats, body, at_top=True):
    full = fx_geo.NAME.format(name)
    g = bpy.data.node_groups.get(full)
    if g:                                               # celui d'un jumeau, ou un reste
        g.name = full + " (ancien)"
        _scrap(g)
    m = o.modifiers.new(MOD, "NODES")
    m.node_group = fx_geo.group(name, floats, body)
    for n, v in (("stiff", o.ak_rig.stiff), ("volume", o.ak_rig.vol), ("Matière", o.active_material)):
        q = _socket(m, n)
        if q:
            getattr(m.properties.inputs, q).value = v
    if at_top:
        o.modifiers.move(len(o.modifiers) - 1, 0)       # avant les effets
    return m


def _mine(o, key):
    """L'objet de travail rangé là est-il à ce calque ? Oui aussi s'il a été renommé ; non s'il a été dupliqué, tant que l'autre s'en sert"""
    x = o.get(key)
    if not isinstance(x, bpy.types.Object):
        return False
    other = bpy.data.objects.get(x.get("ak_pour", ""))
    return other == o or other is None or other.get(key) != x


def _free(o, key):
    x, own = o.get(key), _mine(o, key)
    if key in o:
        del o[key]
    if own and x.users <= 1:
        me = x.data
        bpy.data.objects.remove(x)
        if me and not me.users:
            bpy.data.meshes.remove(me)


def _cloud(name, P, attrs):
    """Objet de travail, jamais posé dans la scène : des points et leurs influences"""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(*p, 0) for p in P], [], [])
    for n, v in attrs.items():
        me.attributes.new(n, "FLOAT", "POINT").data.foreach_set("value", v)
    return bpy.data.objects.new(name, me)


def bare(o):
    """Le tracé part-il nu vers un effet qui saura le remplir ?"""
    return any(m.name.startswith(fx_geo.MOD) and m.name != MOD for m in o.modifiers)


def build(o):
    """Refait la déformation d'après les pins présents"""
    L = pins(o)
    _drop(o)
    _free(o, "ak_livre")
    form = rig_shape.ensure(o, L)
    if not L:
        from . import fx
        for k in (WHO, "ak_rig_sim", "ak_rig_pour", "ak_poids", "ak_rig_nu"):
            if k in o:
                del o[k]
        _free(o, "ak_suiveur")
        if o.type == "CURVE" and not bare(o) and "ak_roto" not in o:
            o.data.fill_mode = "BOTH"
        o.update_tag()
        return
    H, sim = hand(o) if o.type == "CURVE" else {}, live(o)
    floats = ["stiff", "cuts", *["volume"] * bool(form), *(n for k in sim for n in (f"x{k}", f"y{k}"))]
    book = None
    if H:
        n = count(o)
        A = {"ak_m": [float(i in H) for i in range(n)]}
        for k, c in enumerate(L):
            A[f"ak_p{k}"] = [float(H.get(i, {}).get(str(c[AT]), 0)) for i in range(n)]
        book = _cloud(f"Influences – {o.name}", [(0, 0)] * n, A)
        o["ak_livre"], book["ak_pour"] = book, o.name
    nude = bare(o)
    m = _mount(o, f"{MOD} {o.name}", floats, _body(o, L, book, not nude, form))
    getattr(m.properties.inputs, _socket(m, "cuts")).value = o.ak_rig.cuts
    if o.type == "CURVE" and "ak_roto" not in o:
        o.data.fill_mode = "NONE"
    o[WHO], o["ak_rig_sim"], o["ak_rig_pour"], o["ak_rig_nu"] = [c.name for c in L], bool(sim), o.name, nude
    _follow_build(o, L, floats, form)
    _sig.pop(o.name, None)
    dirty.add(o.name)
    o.update_tag()


# ---------------------------------------------------------------- nuls suiveurs
def spots(o):
    try:
        return json.loads(o.get("ak_suivis", "[]"))
    except (TypeError, ValueError):
        return []


def _follow_build(o, L, floats, form):
    P = spots(o)
    old, mine = o.get("ak_suiveur"), _mine(o, "ak_suiveur")
    if not P:
        return
    H = hand(o)
    A = {}
    if any(q[2] in H for q in P):
        A["ak_m"] = [float(q[2] in H) for q in P]
        for k, c in enumerate(L):
            A[f"ak_p{k}"] = [float(H.get(q[2], {}).get(str(c[AT]), 0)) for q in P]
    x = _cloud(f"Suiveur – {o.name}", [q[:2] for q in P], A)
    x["ak_pour"], x.parent = o.name, o
    x.ak_rig.stiff, x.ak_rig.vol = o.ak_rig.stiff, o.ak_rig.vol
    _mount(x, f"{MOD} suiveur {o.name}", floats, lambda net, geo, I: _follower(net, geo, I, L, bool(A), form))
    for n in bpy.data.objects:                          # les nuls passent de l'ancien au nouveau
        c = n.constraints.get(MOD)
        if c and mine and c.target == old:
            c.target = x
    _free(o, "ak_suiveur")
    o["ak_suiveur"] = x


def add_null(context, o, x, y, vert=-1, turn=True, name=None):
    """Un nul accroché à un point de la forme, qui la suit une fois pliée. Il se parente comme un autre calque."""
    from .empile import add_layer
    P = spots(o)
    i = next((i for i, q in enumerate(P) if vert >= 0 and q[2] == vert or vert < 0 and q[2] < 0 and abs(q[0] - x) + abs(q[1] - y) < 1e-5), None)
    if i is None:
        i = len(P)
        P.append([x, y, vert])
        o["ak_suivis"] = json.dumps(P)
    build(o)
    n = add_layer(context, bpy.data.objects.new(name or f"Suit {o.name}", None))
    n.empty_display_size, n.location = .3, (0, 0, 0)
    c = n.constraints.new("GEOMETRY_ATTRIBUTE")
    c.name, c.target, c.attribute_name, c.data_type, c.domain, c.sample_index = MOD, o["ak_suiveur"], "ak_suit", "FLOAT4X4", "POINT", i
    c.apply_target_transform, c.mix_loc, c.mix_rot, c.mix_scl, c.mix_mode = True, True, turn, False, "BEFORE_FULL"
    f = n.constraints.new("LIMIT_LOCATION")             # sa place dans la pile ne dépend pas de la forme suivie
    f.name, f.use_min_z, f.use_max_z = MOD + " pile", True, True
    f.min_z = f.max_z = n.delta_location.z
    return n


# ---------------------------------------------------------------- physique calculée d'avance
dirty, _sig = set(), {}


def _positions(o, L, a, b):
    """Pins image par image, dans le calque (pixels, y vers le haut)"""
    P = np.empty((b - a + 1, len(L), 2))
    for k, c in enumerate(L):
        t = T()
        still = not (t and t.curves_for(c, "location")) and not expr_notes.on(c, "location") and not (c.animation_data and any(d.data_path == "location" for d in c.animation_data.drivers))
        if still:
            P[:, k] = c.location[0] * PX, c.location[1] * PX
            continue
        for f in range(a, b + 1):
            P[f - a, k] = [v * PX for v in exprs.post(c, "location", f)[:2]]
    return P


def bake(o, scene):
    """→ vrai si la simulation a été refaite"""
    L, q = pins(o), o.ak_rig
    sim = live(o)
    m = o.modifiers.get(MOD)
    if not sim or m is None or _socket(m, f"x{sim[0]}") is None:
        return False
    a, b, fps = scene.frame_start, scene.frame_end, scene.render.fps / scene.render.fps_base
    P = _positions(o, L, a, b)
    M = np.tile(np.eye(2), (len(P), 1, 1))
    E = np.zeros((len(P), 2))
    if q.follow:
        for f in range(a, b + 1):
            w = exprs.matrix(o, f)
            M[f - a], E[f - a] = [[w[0][0], w[0][1]], [w[1][0], w[1][1]]], (w[0][3] * PX, w[1][3] * PX)
    S = {"amount": q.amount / 100, "freq": q.freq, "damp": q.damp / 100, "inertia": q.inertia, "gravity": q.gravity,
         "wind": q.wind, "mode": int(q.mode), "wfreq": q.wfreq, "woff": q.woff / 100, "wdir": q.wdir}
    mass = [c.ak_masse for c in L]
    sig = zlib.crc32(P.tobytes() + M.tobytes() + E.tobytes() + repr((sorted(S.items()), mass, chains(L), a, fps)).encode())
    if _sig.get(o.name) == sig:
        return False
    down = np.array([1.0, -1.0])                        # l'y d'After descend
    W = np.einsum("fij,fkj->fki", M, P) + E[:, None]
    out = rm.simulate(W * down, chains(L), 1 / fps, S, mass) * down
    det = np.linalg.det(M)
    M[np.abs(det) < 1e-6] = np.eye(2)
    D = np.einsum("fij,fkj->fki", np.linalg.inv(M), out - W)
    for x in (o, o.get("ak_suiveur")):
        m = x.modifiers.get(MOD) if isinstance(x, bpy.types.Object) else None
        for k in sim if m else ():
            for i, n in enumerate("xy"):
                s = _socket(m, f"{n}{k}")
                if s:
                    expr_valeurs._curve(x, f'modifiers["{MOD}"].properties.inputs.{s}.value', None, a, D[:, k, i])
        x and x.update_tag()
    _sig[o.name] = sig
    return True


def shift(o, L, f):
    """Ce que la physique ajoute à chaque pin à l'image f, en pixels"""
    out, m, ad = np.zeros((len(L), 2)), o.modifiers.get(MOD), o.animation_data
    if m and ad and o.get("ak_rig_sim"):
        D = {d.data_path: d for d in ad.drivers if MOD in d.data_path}
        for k in range(len(L)):
            for i, n in enumerate("xy"):
                d = D.get(f'modifiers["{MOD}"].properties.inputs.{_socket(m, f"{n}{k}")}.value')
                if d:
                    out[k, i] = d.evaluate(f)
    return out


def now(o, L, f=None, sway=True):
    """Où sont les pins, dans le calque : (positions en pixels, rotations)"""
    P = np.array([[c.location.x + c.delta_location.x, c.location.y + c.delta_location.y] for c in L], float).reshape(-1, 2) * PX
    if sway:
        P = P + shift(o, L, bpy.context.scene.frame_current if f is None else f)
    return P, [c.rotation_euler.z + c.delta_rotation_euler.z for c in L]


def bent(o, P, L=None, sway=True):
    """Points P du calque (pixels) une fois pliés → (points, a, b)"""
    L = pins(o) if L is None else L
    if not L:
        P = np.asarray(P, float).reshape(-1, 2)
        return P, np.ones(len(P)), np.zeros(len(P))
    Q, r = now(o, L, sway=sway)
    R, x = rest(L), rig_shape.cage(o)
    N, a, b = rm.skin(P, matrix(o, P, L), R, Q, rm.turns(R, Q, chains(L), r))
    if x and o.ak_rig.vol and len(N):
        c = rig_shape.centre(x, P)
        N = N + rm.swell(np.asarray(P, float).reshape(-1, 2) - c[:, :2], a, b, o.ak_rig.vol * c[:, 2])
    return N, a, b


# ---------------------------------------------------------------- poser, enlever
def add_pin(context, o, x, y, chain=None, key=True):
    """Pin au point (x, y) du calque non plié"""
    L = pins(o)
    if not L and not o.ak_rig.is_property_set("zone"):  # un nouveau rig suit la forme ; ceux d'avant restent comme ils sont
        o.ak_rig.zone, o.ak_rig.vol = "FORM", 1
    n = 1 + max((c[AT] for c in L), default=0)
    p = bpy.data.objects.new(f"Pin {n} – {o.name}", None)
    p.empty_display_type, p.empty_display_size, p.show_in_front = "SPHERE", .07, True
    (o.users_collection[0] if o.users_collection else context.collection).objects.link(p)
    p.parent, p.location = o, (x, y, 0)
    p[AT], p["ak_rest"], p["ak_chaine"] = n, (x, y, 0.0), chain or max(chains(L), default=1)
    if hasattr(p, "ak_ordre"):
        p.ak_ordre = o.ak_ordre
    if key:
        p.keyframe_insert("location", frame=context.scene.frame_current)
    build(o)
    return p


def remove(o, L):
    for c in L:
        bpy.data.objects.remove(c)
    build(o)


def twin(old, new, context):
    """Un calque dupliqué emporte ses propres pins"""
    for c in [c for c in old.children if c.get(AT) or c.get("ak_pin")]:
        q = c.copy()
        if c.animation_data and c.animation_data.action:
            q.animation_data.action = c.animation_data.action.copy()
        (new.users_collection[0] if new.users_collection else context.collection).objects.link(q)
        q.parent, q.matrix_parent_inverse = new, c.matrix_parent_inverse
        q.name = c.name.split(" – ")[0] + f" – {new.name}"
        if hasattr(q, "ak_ordre"):
            q.ak_ordre = new.ak_ordre
    if "ak_suivis" in new:                              # les nuls suiveurs restent à l'original
        del new["ak_suivis"]
    for k in ("ak_suiveur", "ak_livre"):
        if k in new:
            del new[k]


def moved_in(pairs):
    """Dossier copié : les nuls copiés suivent les calques copiés"""
    for o, n in pairs:
        old = o.get("ak_suiveur") if isinstance(o, bpy.types.Object) else None
        if not isinstance(old, bpy.types.Object):
            continue
        build(n)
        for _o, q in pairs:
            c = q.constraints.get(MOD) if isinstance(q, bpy.types.Object) else None
            if c and c.target == old:
                c.target = n["ak_suiveur"]


# ---------------------------------------------------------------- veille
def tidy():
    """Pin supprimé, calque copié, effet ajouté, animation retouchée : tout se remet d'accord tout seul"""
    try:
        s = bpy.context.scene
        for c in [c for c in bpy.data.objects if (c.get(AT) or c.get("ak_pin")) and c.parent is None]:
            bpy.data.objects.remove(c)                  # son calque n'est plus là
        held = {c.parent for c in bpy.data.objects if c.get(AT)}      # o.children relit tout le projet à chaque fois
        for o in [o for o in bpy.data.objects if WHO in o or o in held] if in_comp(s) or dirty else ():
            if not o.users_collection:
                continue
            names = [c.name for c in pins(o)]
            if names and rig_shape.stale(o):
                build(o)
            if list(o.get(WHO, [])) != names or names and (o.get("ak_rig_pour") != o.name or o.modifiers.get(MOD) is None or bool(o.get("ak_rig_nu")) != bare(o)):
                build(o)
        from .index import mine
        for n in bpy.data.objects:
            c = n.constraints.get(MOD + " pile") if n.type == "EMPTY" else None
            if c and not mine(n) and abs(c.min_z - n.delta_location.z) > 1e-6:
                c.min_z = c.max_z = n.delta_location.z
        if dirty and not any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows):
            dirty.clear()
            for o in s.objects:
                if o.get("ak_rig_sim"):
                    bake(o, s)
    except ReferenceError:
        pass
    except Exception:
        import traceback
        traceback.print_exc()
    return .4


@bpy.app.handlers.persistent
def _seen(scene, deps):
    rig_shape.seen(deps)
    if any(o.get("ak_rig_sim") for o in scene.objects):
        if any(isinstance(u.id, bpy.types.Action) or isinstance(u.id, bpy.types.Object) and (u.is_updated_transform or u.id.get(AT)) or isinstance(u.id, bpy.types.Scene) for u in deps.updates):
            dirty.add("*")


@bpy.app.handlers.persistent
def _before(*_a):
    """Le rendu part avec une simulation à jour"""
    tidy()


def register():
    bpy.utils.register_class(Rig)
    bpy.types.Object.ak_rig = PointerProperty(type=Rig)
    bpy.types.Object.ak_masse = FloatProperty(name="Masse", description="Un pin lourd réagit plus lentement au vent et au ressort", default=1, min=.05, max=50, soft_max=5, update=lambda s, c: dirty.add("*"))
    bpy.app.handlers.depsgraph_update_post.append(_seen)
    bpy.app.handlers.render_init.append(_before)
    bpy.app.timers.register(tidy, first_interval=1, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(tidy):
        bpy.app.timers.unregister(tidy)
    for h, f in ((bpy.app.handlers.depsgraph_update_post, _seen), (bpy.app.handlers.render_init, _before)):
        if f in h:
            h.remove(f)
    dirty.clear()
    _sig.clear()
    rig_shape._known.clear()
    del bpy.types.Object.ak_rig, bpy.types.Object.ak_masse
    bpy.utils.unregister_class(Rig)
