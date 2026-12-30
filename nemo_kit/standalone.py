"""Un fichier enregistré se lit aussi sans Nemo Kit. Blender ne sait pas animer un texte : juste avant l'enregistrement, chaque texte qui change
reçoit une bascule native entre ses textes, retirée juste après. À l'écran, avec le kit, rien ne change et rien ne coûte."""
import bpy
from . import axes_pose, blur, expr_notes, expr_valeurs, lettres, source_text, text_noeuds, text_range
from .net import Net

MOD, WHICH = "AK Sans kit", "ak_texte_n"
MOST = 1500                                             # textes différents dans un calque ; au-delà, le fichier grossirait trop
_undo = []


def changes(o, s):
    """(textes différents, rang de chacun image par image), ou rien si le texte est fixe"""
    from .temps_lecture import case, clock
    if o.type != "FONT" or o.library or o.mode != "OBJECT" or not (source_text.KEY in o or expr_notes.rec(o, expr_notes.TEXT)):
        return None
    L, N = {}, []
    for f in range(s.frame_start, s.frame_end + 1):
        v = source_text.body(o, case(clock(s, f)(o)))
        if v is None:
            return None
        N.append(L.setdefault(v, len(L)))
    return (list(L), N) if 1 < len(L) <= MOST or L and list(L) != [o.data.body] and len(L) == 1 else None


def _switch(net, kind, L, n):
    w = net("GeometryNodeIndexSwitch", data_type=kind)
    while len(w.index_switch_items) < len(L):
        w.index_switch_items.new()
    w.inputs["Index"].default_value = 0
    net.tree.links.new(n, w.inputs["Index"])
    return w


def _number(g):
    return g.interface.new_socket("Numéro", in_out="INPUT", socket_type="NodeSocketInt").identifier


def _strings(o, L):
    """Lettres animées, ou à plusieurs styles : elles partent déjà d'une chaîne, qui devient la bonne chaîne du moment"""
    vus = [lettres.montre(o, v) for v in L]             # ses petites majuscules en sont
    out = [_swap(o.modifiers[text_range.FIRST], {"Texte": vus})]
    if axes_pose.NOM in o.modifiers:                    # ses lettres sont redessinées d'après la même chaîne
        out.append(_swap(o.modifiers[axes_pose.NOM], {"Texte": vus}))
    if lettres.on(o) and lettres.MOD in o.modifiers:    # et la suite de leurs styles avec elle
        out.append(_swap(o.modifiers[lettres.MOD], {"Texte": vus, "Lettres": lettres.table(o, L)[3]}))
    return out


def _swap(m, given):
    """Dans ce modificateur, chaque prise de texte nommée devient un choix parmi ses valeurs"""
    old = m.node_group
    g = old.copy()
    sid, net = _number(g), Net(g)
    ins = [n for n in g.nodes if n.type == "GROUP_INPUT"]
    for name, L in given.items():
        if name not in ins[0].outputs:
            continue
        w = _switch(net, "STRING", L, ins[0].outputs["Numéro"])
        for i, v in enumerate(L):
            w.inputs[i + 1].default_value = v
        for q in [q for n in ins for q in n.outputs[name].links]:
            g.links.new(w.outputs[0], q.to_socket)
    I = {k: v.value for k, v in text_noeuds.inputs(m).items()}

    def fill(g):
        m.node_group = g
        for k, v in text_noeuds.inputs(m).items():
            if k in I:
                v.value = I[k]
    fill(g)
    _undo.append(lambda: (fill(old), bpy.data.node_groups.remove(g)))
    return m, sid


def _shapes(o, L):
    """Texte simple : un texte caché par valeur, avec tous les réglages du calque"""
    g = bpy.data.node_groups.new(MOD, "GeometryNodeTree")
    g.is_modifier = True
    for way in ("INPUT", "OUTPUT"):
        g.interface.new_socket("Géométrie", in_out=way, socket_type="NodeSocketGeometry")
    sid, net, made = _number(g), Net(g), []
    w = _switch(net, "GEOMETRY", L, net("NodeGroupInput").outputs["Numéro"])
    for i, v in enumerate(L):
        d = o.data.copy()
        d.body = v
        x = bpy.data.objects.new(f"{MOD} {o.name} {i + 1}", d)
        made.append(x)
        g.links.new(net("GeometryNodeObjectInfo", {"Object": x}).outputs["Geometry"], w.inputs[i + 1])
    net("NodeGroupOutput", {0: w.outputs[0]})
    m = o.modifiers.new(MOD, "NODES")
    m.node_group = g
    o.modifiers.move(len(o.modifiers) - 1, 0)

    def back():
        o.modifiers.remove(o.modifiers[MOD])
        bpy.data.node_groups.remove(g)
        D = [x.data for x in made]
        bpy.data.batch_remove(made)
        bpy.data.batch_remove(D)
    _undo.append(back)
    return [(m, sid)]


@bpy.app.handlers.persistent
def _before(*_a):
    from .fx_noeuds import drive
    _after()
    for s in bpy.data.scenes:
        for o in s.objects:
            q = changes(o, s) if WHICH not in o else None
            if not q:
                continue
            path = f'["{WHICH}"]'
            o[WHICH] = 0.0
            expr_valeurs._curve(o, path, None, s.frame_start, q[1])
            lines = []
            for m, sid in (_strings if text_range.FIRST in o.modifiers else _shapes)(o, q[0]):
                lines.append(f'modifiers["{m.name}"].properties.inputs.{sid}.value')
                drive(o, m, sid, WHICH)

            def clean(o=o, path=path, lines=lines):
                for line in lines:
                    o.driver_remove(line)
                o.driver_remove(path)
                del o[WHICH]
            _undo.append(clean)
    blur.keep(True)                                     # un calque sans flou reste net dans le fichier aussi
    _undo.append(lambda: blur.keep(False))


@bpy.app.handlers.persistent
def _after(*_a):
    while _undo:
        try:
            _undo.pop()()
        except (ReferenceError, KeyError, RuntimeError, TypeError) as e:
            print("Nemo Kit, retour après enregistrement :", e)


@bpy.app.handlers.persistent
def _loaded(*_a):
    """Le fichier revient dans Nemo Kit : la bascule laisse la place au vrai texte"""
    from . import fx
    _undo.clear()
    old = [o for o in bpy.data.objects if WHICH in o]
    for o in old:
        for d in [d for d in o.animation_data.drivers if d.data_path == f'["{WHICH}"]' or any(t.data_path == f'["{WHICH}"]' for v in d.driver.variables for t in v.targets)]:
            o.animation_data.drivers.remove(d)
        del o[WHICH]
        if MOD in o.modifiers:
            o.modifiers.remove(o.modifiers[MOD])
        else:
            fx.rebuild(o)
    if old:
        for x in [x for x in bpy.data.objects if x.name.startswith(MOD + " ") and not x.users_scene]:
            d = x.data
            bpy.data.objects.remove(x)
            if d and not d.users:
                bpy.data.curves.remove(d)
        for g in [g for g in bpy.data.node_groups if not g.users and any(i.name == "Numéro" for i in g.interface.items_tree)]:
            bpy.data.node_groups.remove(g)


HOOKS = (("save_pre", _before), ("save_post", _after), ("save_post_fail", _after), ("load_post", _loaded))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    _after()
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
