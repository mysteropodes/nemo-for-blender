"""Des nuls sur les points d'un tracé, tous ou ceux qu'on a choisis : ils les tirent, ou ils les suivent.
Tirer passe par une attache native par point ; suivre, par une contrainte et ses pilotes, sans Python. Le rendu marche donc sans Nemo Kit."""
import bpy
from . import pen_points, reperes, rig, trace
from .empile import sync_stack
from .nul_suit import ON, WHICH, wire

MOST = 60


def spots(o):
    """[(tracé, rang dans ce tracé)] de tous les points de la forme, dans l'ordre de leurs numéros"""
    return [(s, i) for s, sp in enumerate(o.data.splines) for i in range(len(sp.bezier_points))]


def held(o):
    """Numéros des points déjà tirés par un nul"""
    return {int(m.name[6:]) - 1 for m in pen_points.hooked(o) if m.name[6:].isdigit()}


def why_not(o, how, pts):
    """Ce qui empêche de poser ces nuls, en clair, ou None"""
    if not pts:
        return "Tous ces points suivent déjà un nul"
    if len(pts) > MOST:
        return f"{len(pts)} points : {MOST} au plus"
    if how != "DRIVE":
        return None
    if "ak_relie" in o:
        return "Les points de cette forme suivent déjà des calques"
    if rig.pins(o):
        return "Shapper plie cette forme : ses pins la bougent déjà. Un nul peut seulement suivre ses points"
    if trace.animated(o):
        return "Cette forme a un tracé animé : enlever ses clés de Tracé d'abord, ou choisir des nuls qui suivent"
    return None


def _renumber(cu, to, sizes):
    """Le tracé a gagné, perdu ou retourné des points : chaque nul garde le sien. to : [[(tracé, rang) d'arrivée ou None]] pour chaque point d'avant"""
    first = [sum(sizes[:s]) for s in range(len(sizes))]
    flat = [q for L in to for q in L]
    for o in [o for o in bpy.data.objects if o.data == cu]:
        H = {m: int(m.name[6:]) - 1 for m in pen_points.hooked(o) if m.name[6:].isdigit()}
        H = {m.name: k for m, k in H.items()}
        for name in H:
            o.modifiers[name].name = "~" + name             # deux passes : les numéros peuvent s'échanger
        for name, k in H.items():
            m, q = o.modifiers["~" + name], flat[k] if k < len(flat) else None
            if q is None:
                o.modifiers.remove(m)
                continue
            n = first[q[0]] + q[1]
            m.name = f"Point {n + 1}"
            m.vertex_indices_set([n * 3, n * 3 + 1, n * 3 + 2])
        for e in [e for e in bpy.data.objects if WHICH in e and e.constraints.get(ON) and e.constraints[ON].target == o]:
            s, i = e[WHICH]
            L = to[s] if s < len(to) else []
            near = sorted((abs(j - i), q) for j, q in enumerate(L) if q)
            if near and near[0][1] != (s, i):               # le point est parti : son plus proche voisin
                e[WHICH] = near[0][1]
                wire(e)


pen_points.MOVED[:] = [_renumber]


def _null(o, name, at):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type, e.empty_display_size = "PLAIN_AXES", .25
    o.users_collection[0].objects.link(e)
    e.location, e.ak_ordre = at, o.ak_ordre - 1
    if o.get("ak_3d"):
        e["ak_3d"] = True
    return e


def drive(context, o, pts):
    """Un nul par point : bouger, animer ou parenter un nul bouge ce point"""
    all_, first, made = spots(o), len(pen_points.hooked(o)), []
    for k in pts:
        s, i = all_[k]
        p = o.matrix_world @ o.data.splines[s].bezier_points[i].co
        z = p.z - o.delta_location.z * reperes.range_3d(o) if o.get("ak_3d") else 0     # le rang du calque n'est pas une profondeur réglée
        made.append((_null(o, f"{o.name} · point {k + 1}", (p.x, p.y, z)), k))
    context.view_layer.update()
    for n, (e, k) in enumerate(made):
        m = o.modifiers.new(f"Point {k + 1}", "HOOK")
        m.object = e
        m.vertex_indices_set([k * 3, k * 3 + 1, k * 3 + 2])
        m.matrix_inverse = e.matrix_world.inverted() @ o.matrix_world
        m.show_expanded = False
        o.modifiers.move(len(o.modifiers) - 1, first + n)       # avant les effets, qui partent du tracé déjà bougé
    sync_stack(context.scene)
    return [e for e, _k in made]


def follow(context, o, pts, turn=False):
    """Un nul par point, qui le suit : clés de Tracé, plume, mouvement du calque. Sa propre position reste libre : elle s'ajoute"""
    all_, name = spots(o), lambda k: f"Suit le point {k + 1} – {o.name}"
    if rig.pins(o):                                     # plié par Shapper : ses nuls à lui savent où va le point
        co = lambda k: o.data.splines[all_[k][0]].bezier_points[all_[k][1]].co
        return [rig.add_null(context, o, *co(k)[:2], vert=k, turn=turn, name=name(k)) for k in pts]
    made = []
    for k in pts:
        e = _null(o, name(k), (0, 0, 0))
        _tie(e, o, *all_[k])
        made.append(e)
    sync_stack(context.scene)
    return made


def _tie(e, o, s, i):
    """La place du point dans la compo, lue par des pilotes simples"""
    c = e.constraints.new("TRANSFORM")
    c.name, c.target, c.map_to, c.mix_mode = ON, o, "LOCATION", "ADD"
    e[WHICH] = [s, i]
    wire(e)
