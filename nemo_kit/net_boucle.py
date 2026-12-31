"""Des calculs dans un groupe à eux, et une boucle dans le composite, qui n'en a pas : le tour est écrit une seule fois, dans un groupe de nœuds, et ce groupe se répète.
Dérouler tous les tours dans le même arbre figeait Blender : à chaque nœud ajouté, il relit tout l'arbre."""
import bpy
from .nombres import N

NOM, MARQUE = "Nemo Kit – boucle", "ak_boucle"
GENRES = {"VECTOR": "NodeSocketVector", "RGBA": "NodeSocketColor"}


def menage():
    """Les groupes des constructions d'avant, que plus rien n'utilise"""
    for g in [g for g in bpy.data.node_groups if MARQUE in g and not g.users]:
        bpy.data.node_groups.remove(g)


def ailleurs(net, f):
    """f, dont les nœuds se posent hors du tour : un réglage du calque reste avec les autres"""
    lieu = net.tree, net.dehors

    def g(*a, **k):
        ici = net.tree, net.dehors
        net.tree, net.dehors = lieu
        try:
            return f(*a, **k)
        finally:
            net.tree, net.dehors = ici
    return g


def _groupe(net, entrees, f):
    """Écrit f(prises des entrées) dans un groupe à lui. entrees : [(nom, genre)]. f rend [(genre, valeur)]. Une prise d'un autre arbre lue par f devient une entrée de plus → (groupe, ces prises)"""
    menage()
    g = bpy.data.node_groups.new(NOM, net.tree.bl_idname)
    g[MARQUE] = True
    entree, lues = g.nodes.new("NodeGroupInput"), {}

    def ouvre(nom, genre, sens="INPUT"):
        g.interface.new_socket(nom, in_out=sens, socket_type=GENRES.get(genre, "NodeSocketFloat"))
        return entree.outputs[len(entree.outputs) - 2] if sens == "INPUT" else None      # la dernière est la prise vide

    def dehors(v):
        k = v.as_pointer()
        if k not in lues:
            lues[k] = v, ouvre(f"E{len(lues) + 1}", v.type)
        return lues[k][1]
    prises = [ouvre(*e) for e in entrees]
    ici = net.tree, net.dehors, net.x, net.y
    net.tree, net.dehors, net.x, net.y = g, dehors, 0, 0
    try:
        out = f(prises)
        for i, (genre, _v) in enumerate(out):
            ouvre(f"S{i + 1}", genre, "OUTPUT")
        net("NodeGroupOutput", {i: getattr(v, "v", v) for i, (_g, v) in enumerate(out)})
    finally:
        net.tree, net.dehors, net.x, net.y = ici
    return g, [v for v, _e in lues.values()]


def a_part(net, f):
    """f() → des nombres, calculés dans un groupe à eux, dans le composite ou dans une matière. Ailleurs, rien ne change"""
    kind = {"CompositorNodeTree": "CompositorNodeGroup", "ShaderNodeTree": "ShaderNodeGroup"}.get(net.tree.bl_idname)
    if kind is None:
        return f()
    g, lues = _groupe(net, (), lambda _p: [("VALUE", v) for v in f()])
    return [N(net, q) for q in net(kind, dict(enumerate(lues)), node_tree=g).outputs]


def boucle(net, names, step, tours):
    """step(rang, {nom : somme en cours}) → {nom : somme suivante}. names : nom → « VECTOR » ou « FLOAT »"""
    n_ = lambda genre, v: v if genre == "VECTOR" else N(net, v)

    def tour(prises):
        out = step(N(net, prises[0]), {n: n_(k, q) for (n, k), q in zip(names.items(), prises[1:])})
        return [(k, out[n]) for n, k in names.items()]
    g, lues = _groupe(net, [("Rang", "VALUE"), *names.items()], tour)
    s, fixes = [(0, 0, 0) if k == "VECTOR" else 0.0 for k in names.values()], dict(enumerate(lues, len(names) + 1))
    for k in range(tours):
        s = list(net("CompositorNodeGroup", {0: float(k), **dict(enumerate(s, 1)), **fixes}, node_tree=g).outputs)
    return {n: n_(k, q) for (n, k), q in zip(names.items(), s)}
